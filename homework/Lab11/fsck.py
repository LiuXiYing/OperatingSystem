#! /usr/bin/env python3

import argparse
import random
import string
import sys

DEBUG = False


def dprint(msg):
    if DEBUG:
        print(msg)


printOps   = True
printState = True
printFinal = True


class bitmap:
    def __init__(self, size):
        self.size = size
        self.bmap = []
        for num in range(size):
            self.bmap.append(0)
        self.numAllocated = 0

    def corrupt(self, which):
        assert(which < self.size and which >= 0)
        # 翻转指定位
        self.bmap[which] = 1 - self.bmap[which]
        return

    def alloc(self):
        if self.numAllocated == self.size:
            return -1
        while True:
            num = random.randint(0, self.size - 1)
            if self.bmap[num] == 0:
                self.bmap[num] = 1
                self.numAllocated += 1
                return num
        return

    def findFree(self):
        if self.numAllocated == self.size:
            return -1
        while True:
            num = random.randint(0, self.size - 1)
            if self.bmap[num] == 0:
                return num
        return

    def free(self, num):
        assert(self.bmap[num] == 1)
        self.numAllocated -= 1
        self.bmap[num] = 0

    def markAllocated(self, num):
        assert(self.bmap[num] == 0)
        self.numAllocated += 1
        self.bmap[num] = 1

    def numFree(self):
        return self.size - self.numAllocated

    def dump(self):
        s = ''
        for i in range(len(self.bmap)):
            s += str(self.bmap[i])
        return s


class block:
    def __init__(self, ftype):
        assert(ftype == 'd' or ftype == 'f' or ftype == 'free')
        self.ftype = ftype
        # 以下字段仅用于目录块
        self.dirUsed = 0
        self.maxUsed = 32
        self.dirList = []
        self.data    = ''

    def dump(self):
        if self.ftype == 'free':
            return '[]'
        elif self.ftype == 'd':
            rc = ''
            for d in self.dirList:
                # d 的格式为 (名称, 索引节点号)
                short = '(%s,%s)' % (d[0], d[1])
                if rc == '':
                    rc = short
                else:
                    rc += ' ' + short
            return '[' + rc + ']'
        else:
            return '[%s]' % self.data

    def setType(self, ftype):
        assert(self.ftype == 'free')
        self.ftype = ftype

    def getType(self):
        return self.ftype

    def addData(self, data):
        assert(self.ftype == 'f')
        self.data = data

    def getNumEntries(self):
        assert(self.ftype == 'd')
        return self.dirUsed

    def getFreeEntries(self):
        assert(self.ftype == 'd')
        return self.maxUsed - self.dirUsed

    def getEntry(self, num):
        assert(self.ftype == 'd')
        assert(num < self.dirUsed)
        return self.dirList[num]

    def addDirEntry(self, name, inum):
        assert(self.ftype == 'd')
        self.dirList.append((name, inum))
        self.dirUsed += 1
        assert(self.dirUsed <= self.maxUsed)

    def delDirEntry(self, name):
        assert(self.ftype == 'd')
        tname = name.split('/')
        dname = tname[len(tname) - 1]
        for i in range(len(self.dirList)):
            if self.dirList[i][0] == dname:
                self.dirList.pop(i)
                self.dirUsed -= 1
                return
        assert(1 == 0)

    def dirEntryExists(self, name):
        assert(self.ftype == 'd')
        for d in self.dirList:
            if name == d[0]:
                return True
        return False

    def getDirEntries(self):
        return self.dirList

    def setDirEntry(self, index, contents):
        self.dirList[index] = contents
        return

    def free(self):
        assert(self.ftype != 'free')
        if self.ftype == 'd':
            # 删除目录前应仅剩 . 和 .. 两项
            assert(self.dirUsed == 2)
            self.dirUsed = 0
        self.data  = ''
        self.ftype = 'free'


class inode:
    def __init__(self, ftype='free', addr=-1, refCnt=1):
        self.setAll(ftype, addr, refCnt)

    def setAll(self, ftype, addr, refCnt):
        assert(ftype == 'd' or ftype == 'f' or ftype == 'free')
        self.ftype  = ftype
        self.addr   = addr
        self.refCnt = refCnt

    def incRefCnt(self):
        self.refCnt += 1

    def decRefCnt(self):
        self.refCnt -= 1

    def getRefCnt(self):
        return self.refCnt

    def setType(self, ftype):
        assert(ftype == 'd' or ftype == 'f' or ftype == 'free')
        self.ftype = ftype

    def setAddr(self, blk):
        self.addr = blk

    def getSize(self):
        if self.addr == -1:
            return 0
        else:
            return 1

    def getAddr(self):
        return self.addr

    def getType(self):
        return self.ftype

    def free(self):
        self.ftype = 'free'
        self.addr  = -1


class fs:
    def __init__(self, numInodes, numData, seedCorrupt, solve):
        self.numInodes   = numInodes
        self.numData     = numData
        self.seedCorrupt = seedCorrupt
        self.solve       = solve

        self.ibitmap = bitmap(self.numInodes)
        self.inodes  = []
        for i in range(self.numInodes):
            self.inodes.append(inode())

        self.dbitmap = bitmap(self.numData)
        self.data    = []
        for i in range(self.numData):
            self.data.append(block('free'))

        # 根目录索引节点号
        self.ROOT = 0

        # 初始化根目录
        self.ibitmap.markAllocated(self.ROOT)
        self.inodes[self.ROOT].setAll('d', 0, 2)
        self.dbitmap.markAllocated(self.ROOT)
        self.data[0].setType('d')
        self.data[0].addDirEntry('.',  self.ROOT)
        self.data[0].addDirEntry('..', self.ROOT)

        # 以下结构仅用于随机工作负载生成器
        self.files      = []
        self.dirs       = ['/']
        self.nameToInum = {'/': self.ROOT}

    def dump(self):
        print('索引节点位图  ' + self.ibitmap.dump())
        print('索引节点表    ', end='')
        for i in range(0, self.numInodes):
            ftype = self.inodes[i].getType()
            if ftype == 'free':
                print('[]', end=' ')
            else:
                typeLabel = '目录' if ftype == 'd' else '文件'
                print('[%s 块:%s 引用:%d]' % (typeLabel, self.inodes[i].getAddr(), self.inodes[i].getRefCnt()), end=' ')
        print('')
        print('数据位图      ' + self.dbitmap.dump())
        print('数据块        ', end='')
        for i in range(self.numData):
            print(self.data[i].dump(), end=' ')
        print('')
        return

    def makeName(self):
        return random.choice(list(string.ascii_lowercase))

    def inodeAlloc(self):
        return self.ibitmap.alloc()

    def inodeFree(self, inum):
        self.ibitmap.free(inum)
        self.inodes[inum].free()

    def dataAlloc(self):
        return self.dbitmap.alloc()

    def dataFree(self, bnum):
        self.dbitmap.free(bnum)
        self.data[bnum].free()

    def getParent(self, name):
        tmp = name.split('/')
        if len(tmp) == 2:
            return '/'
        pname = ''
        for i in range(1, len(tmp) - 1):
            pname = pname + '/' + tmp[i]
        return pname

    def deleteFile(self, tfile):
        if printOps:
            print('unlink("%s");' % tfile)

        inum = self.nameToInum[tfile]
        ftype = self.inodes[inum].getType()

        if self.inodes[inum].getRefCnt() == 1:
            # 先释放数据块
            dblock = self.inodes[inum].getAddr()
            if dblock != -1:
                self.dataFree(dblock)
            # 再释放索引节点
            self.inodeFree(inum)
        else:
            self.inodes[inum].decRefCnt()

        # 从父目录中移除对应目录项
        parent = self.getParent(tfile)
        pinum = self.nameToInum[parent]
        pblock = self.inodes[pinum].getAddr()
        # 删除子目录时递减父目录引用计数
        if ftype == 'd':
            self.inodes[pinum].decRefCnt()
        self.data[pblock].delDirEntry(tfile)

        # 从活动文件列表中移除
        self.files.remove(tfile)
        return 0

    def createLink(self, target, newfile, parent):
        # 查找父目录信息
        parentInum = self.nameToInum[parent]

        # 检查父目录是否还有空闲目录项
        pblock = self.inodes[parentInum].getAddr()
        if self.data[pblock].getFreeEntries() <= 0:
            dprint('*** 创建硬链接失败：父目录空间已满 ***')
            return -1

        if self.data[pblock].dirEntryExists(newfile):
            dprint('*** 创建硬链接失败：目标名称已存在 ***')
            return -1

        # 获取目标文件的索引节点号并增加引用计数
        tinum = self.nameToInum[target]
        self.inodes[tinum].incRefCnt()

        # 向父目录添加新目录项
        tmp = newfile.split('/')
        ename = tmp[len(tmp) - 1]
        self.data[pblock].addDirEntry(ename, tinum)
        return tinum

    def createFile(self, parent, newfile, ftype):
        # 查找父目录信息
        parentInum = self.nameToInum[parent]

        # 检查父目录是否还有空闲目录项
        pblock = self.inodes[parentInum].getAddr()
        if self.data[pblock].getFreeEntries() <= 0:
            dprint('*** 创建失败：父目录空间已满 ***')
            return -1

        # 检查名称在父目录中是否唯一
        blk = self.inodes[parentInum].getAddr()
        if self.data[blk].dirEntryExists(newfile):
            dprint('*** 创建失败：目标名称已存在 ***')
            return -1

        # 分配空闲索引节点
        inum = self.inodeAlloc()
        if inum == -1:
            dprint('*** 创建失败：无可用索引节点 ***')
            return -1

        # 若为目录，则分配数据块并写入 . 和 .. 目录项
        fblock = -1
        if ftype == 'd':
            refCnt = 2
            fblock = self.dataAlloc()
            if fblock == -1:
                dprint('*** 创建失败：无可用数据块 ***')
                self.inodeFree(inum)
                return -1
            else:
                self.data[fblock].setType('d')
                self.data[fblock].addDirEntry('.',  inum)
                self.data[fblock].addDirEntry('..', parentInum)
        else:
            refCnt = 1

        # 初始化新分配的索引节点
        self.inodes[inum].setAll(ftype, fblock, refCnt)

        # 若新建子目录，递增父目录引用计数
        if ftype == 'd':
            self.inodes[parentInum].incRefCnt()

        # 将新目录项写入父目录数据块
        self.data[pblock].addDirEntry(newfile, inum)
        return inum

    def writeFile(self, tfile, data):
        inum = self.nameToInum[tfile]
        curSize = self.inodes[inum].getSize()
        dprint('写入文件：索引节点:%d 当前大小:%d 引用计数:%d' % (inum, curSize, self.inodes[inum].getRefCnt()))
        if curSize == 1:
            dprint('*** 写入失败：文件已满 ***')
            return -1
        fblock = self.dataAlloc()
        if fblock == -1:
            dprint('*** 写入失败：无可用数据块 ***')
            return -1
        else:
            self.data[fblock].setType('f')
            self.data[fblock].addData(data)
        self.inodes[inum].setAddr(fblock)
        if printOps:
            print('fd=open("%s", O_WRONLY|O_APPEND); write(fd, buf, BLOCKSIZE); close(fd);' % tfile)
        return 0

    def doDelete(self):
        dprint('尝试删除文件')
        if len(self.files) == 0:
            return -1
        dfile = self.files[int(random.random() * len(self.files))]
        dprint('尝试删除(%s)' % dfile)
        return self.deleteFile(dfile)

    def doLink(self):
        dprint('尝试创建硬链接')
        if len(self.files) == 0:
            return -1
        parent = self.dirs[int(random.random() * len(self.dirs))]
        nfile = self.makeName()

        # 随机选择一个已有普通文件作为目标
        target = self.files[int(random.random() * len(self.files))]

        # 拼接新链接的完整路径
        if parent == '/':
            fullName = parent + nfile
        else:
            fullName = parent + '/' + nfile

        dprint('尝试创建硬链接(%s -> %s，父目录 %s)' % (target, nfile, parent))
        inum = self.createLink(target, nfile, parent)
        if inum >= 0:
            self.files.append(fullName)
            self.nameToInum[fullName] = inum
            if printOps:
                print('link("%s", "%s");' % (target, fullName))
            return 0
        return -1

    def doCreate(self, ftype):
        dprint('尝试创建文件或目录')
        parent = self.dirs[int(random.random() * len(self.dirs))]
        nfile = self.makeName()
        if ftype == 'd':
            tlist = self.dirs
        else:
            tlist = self.files

        if parent == '/':
            fullName = parent + nfile
        else:
            fullName = parent + '/' + nfile

        dprint('尝试创建(%s %s %s)' % (parent, nfile, ftype))
        inum = self.createFile(parent, nfile, ftype)
        if inum >= 0:
            tlist.append(fullName)
            self.nameToInum[fullName] = inum
            if parent == '/':
                parent = ''
            if ftype == 'd':
                if printOps:
                    print('mkdir("%s/%s");' % (parent, nfile))
            else:
                if printOps:
                    print('creat("%s/%s");' % (parent, nfile))
            return 0
        return -1

    def doAppend(self):
        dprint('尝试追加写入')
        if len(self.files) == 0:
            return -1
        afile = self.files[int(random.random() * len(self.files))]
        dprint('尝试写入(%s)' % afile)
        data = chr(ord('a') + int(random.random() * 26))
        rc = self.writeFile(afile, data)
        return rc

    def pickRandom(self, match):
        inodes = []
        for i in range(len(self.inodes)):
            if self.inodes[i].getType() == match:
                inodes.append(i)
        assert(len(inodes) > 0)
        return random.choice(inodes)

    def findFreeData(self):
        data = []
        for i in range(len(self.data)):
            if self.data[i].getType() == 'free':
                data.append(i)
        assert(len(data) > 0)
        return random.choice(data)

    def corrupt(self, whichCorruption):
        random.seed(self.seedCorrupt)
        num = random.randint(0, 11)
        if whichCorruption != -1:
            num = whichCorruption

        if self.solve:
            print('损坏诊断::', end='')

        if num == 0:
            # 损坏数据位图
            badBit = random.randint(0, self.numData - 1)
            if self.solve:
                print('数据位图第 %d 位被翻转损坏' % badBit)
            self.dbitmap.corrupt(badBit)
        elif num == 1:
            # 损坏索引节点位图
            badBit = random.randint(0, self.numInodes - 1)
            if self.solve:
                print('索引节点位图第 %d 位被翻转损坏' % badBit)
            self.ibitmap.corrupt(badBit)
        elif num == 2 or num == 8:
            # 损坏已分配索引节点的引用计数
            if num == 2:
                badInode = self.pickRandom('f')
            else:
                badInode = self.pickRandom('d')
            if random.randint(0, 1) == 0:
                if self.solve:
                    print('%d 号索引节点引用计数异常增加' % badInode)
                self.inodes[badInode].incRefCnt()
            else:
                if self.solve:
                    print('%d 号索引节点引用计数异常减少' % badInode)
                self.inodes[badInode].decRefCnt()
        elif num == 3 or num == 9:
            # 伪造一个无目录项指向的孤儿索引节点
            badInode = self.pickRandom('free')
            if self.solve:
                print('%d 号索引节点为孤儿节点' % badInode)
            if num == 3:
                self.inodes[badInode].setAll('f', -1, 1)
            else:
                self.inodes[badInode].setAll('d', -1, 1)
        elif num == 4 or num == 10:
            # 篡改索引节点使其指向空闲无效数据块
            if num == 4:
                badInode = self.pickRandom('f')
            else:
                badInode = self.pickRandom('d')
            badData = self.findFreeData()
            if self.solve:
                print('%d 号索引节点指向了空闲无效数据块 %d' % (badInode, badData))
            self.inodes[badInode].setAddr(badData)
        elif num == 5 or num == 11:
            # 篡改正常索引节点的类型
            if num == 5:
                badInode = self.pickRandom('f')
                if self.solve:
                    print('%d 号索引节点类型由文件被篡改为目录' % badInode)
                self.inodes[badInode].setType('d')
            else:
                badInode = self.pickRandom('d')
                if self.solve:
                    print('%d 号索引节点类型由目录被篡改为文件' % badInode)
                self.inodes[badInode].setType('f')
        elif num == 6:
            # 篡改目录块中的某一项，使其指向未分配的索引节点
            badInode = self.pickRandom('d')
            addr = self.inodes[badInode].getAddr()
            dirList = self.data[addr].getDirEntries()
            badIndex = random.randint(0, len(dirList))
            badEntry = dirList[badIndex]
            badInodeNum = self.ibitmap.findFree()
            if self.solve:
                print('%d 号索引节点（目录 %s）：\n  目录项 (\'%s\', %d) 被篡改为指向未分配的索引节点 (%d)' % (badInode, dirList, badEntry[0], badEntry[1], badInodeNum))
            self.data[addr].setDirEntry(badIndex, (badEntry[0], badInodeNum))
        elif num == 7:
            # 篡改目录块中某一项的名称
            badInode = self.pickRandom('d')
            addr = self.inodes[badInode].getAddr()
            dirList = self.data[addr].getDirEntries()
            badIndex = random.randint(0, len(dirList))
            badEntry = dirList[badIndex]
            badName = self.makeName()
            if self.solve:
                print('%d 号索引节点（目录 %s）：\n  目录项 (\'%s\', %d) 的名称被篡改为 (%s)' % (badInode, dirList, badEntry[0], badEntry[1], badName))
            self.data[addr].setDirEntry(badIndex, (badName, badEntry[1]))
        else:
            print('不存在编号为 %d 的损坏类型' % whichCorruption)
            exit(1)
        return

    def run(self, numRequests, whichCorruption):
        self.percentMkdir  = 0.40
        self.percentWrite  = 0.40
        self.percentDelete = 0.20
        self.numRequests   = 20

        for i in range(numRequests):
            rc = -1
            while rc == -1:
                r = random.random()
                if r < 0.3:
                    rc = self.doAppend()
                    dprint('追加写入返回值:%d' % rc)
                elif r < 0.5:
                    rc = self.doDelete()
                    dprint('删除文件返回值:%d' % rc)
                elif r < 0.7:
                    rc = self.doLink()
                    dprint('创建硬链接返回值:%d' % rc)
                else:
                    if random.random() < 0.75:
                        rc = self.doCreate('f')
                        dprint('创建文件返回值:%d' % rc)
                    else:
                        rc = self.doCreate('d')
                        dprint('创建目录返回值:%d' % rc)
                if self.ibitmap.numFree() == 0:
                    print('文件系统索引节点已耗尽；请通过命令行选项增大索引节点总数后重新运行。')
                    exit(1)
                if self.dbitmap.numFree() == 0:
                    print('文件系统数据块已耗尽；请通过命令行选项增大数据块总数后重新运行。')
                    exit(1)

        if self.solve:
            print('文件系统初始状态：\n')
            self.dump()
            print('')

        self.corrupt(whichCorruption)

        if self.solve:
            print('')
        print('文件系统最终状态：\n')
        self.dump()
        print('')

        if not self.solve:
            print('你能找出文件系统发生了哪处损坏吗？\n')

        if printFinal:
            print('\n文件与目录摘要：')
            print('  文件列表：', self.files)
            print('  目录列表：', self.dirs)
            print('')


class ChineseArgumentParser(argparse.ArgumentParser):
    def format_usage(self):
        return '用法：python3 fsck.py [选项]\n'

    def format_help(self):
        lines = [
            '用法：python3 fsck.py [选项]',
            '',
            '可用选项：',
            '  -h, --help                 显示本帮助信息并退出',
            '  -s 整数, --seed 整数        设置初始文件系统的随机种子（默认：0）',
            '  -S 整数, --seedCorrupt 整数 设置元数据损坏的随机种子（默认：0）',
            '  -i 整数, --numInodes 整数   设置文件系统索引节点总数（默认：16）',
            '  -d 整数, --numData 整数     设置文件系统数据块总数（默认：16）',
            '  -n 整数, --numRequests 整数 设置构造初始状态的操作步数（默认：15）',
            '  -p, --printFinal           在末尾输出最终文件列表与目录列表',
            '  -C 整数, --corrupt 整数     指定注入的损坏类型编号（默认：-1 表示随机）',
            '  -c, --compute              显示参考答案（初始状态与损坏诊断结果）',
            '',
        ]
        return '\n'.join(lines)

    def error(self, message):
        sys.stderr.write(self.format_usage())
        sys.stderr.write('参数错误：%s\n' % message)
        sys.exit(2)


# 主程序入口
parser = ChineseArgumentParser(add_help=False)
parser.add_argument('-h', '--help',        action='help')
parser.add_argument('-s', '--seed',        default=0,     type=int, dest='seed')
parser.add_argument('-S', '--seedCorrupt', default=0,     type=int, dest='seedCorrupt')
parser.add_argument('-i', '--numInodes',   default=16,    type=int, dest='numInodes')
parser.add_argument('-d', '--numData',     default=16,    type=int, dest='numData')
parser.add_argument('-n', '--numRequests', default=15,    type=int, dest='numRequests')
parser.add_argument('-p', '--printFinal',  default=False, action='store_true', dest='printFinal')
parser.add_argument('-C', '--corrupt',     default=-1,    type=int, dest='whichCorruption')
parser.add_argument('-c', '--compute',     default=False, action='store_true', dest='solve')

options = parser.parse_args()

print('参数 初始随机种子：', options.seed)
print('参数 损坏随机种子：', options.seedCorrupt)
print('参数 索引节点总数：', options.numInodes)
print('参数 数据块总数：', options.numData)
print('参数 操作步数：', options.numRequests)
print('参数 输出摘要：', '是' if options.printFinal else '否')
print('')

random.seed(options.seed)

printState = False
printOps   = False
printFinal = options.printFinal

# 构造初始文件系统、注入一处损坏并输出结果
f = fs(options.numInodes, options.numData, options.seedCorrupt, options.solve)
f.run(options.numRequests, options.whichCorruption)
